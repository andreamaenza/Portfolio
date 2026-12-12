library(data.table)
library(factorMerger)
library(dplyr)
library(lmtest)
library(sandwich)
vet<-c('2021','1920')
mydata<-as.data.frame(NULL)
for (i in vet){
  prima<-fread(paste("https://www.football-data.co.uk/mmz4281/",i,"/I1.csv",sep=""))
  prima$HomeTeam<-paste(prima$HomeTeam,i,sep="")
  prima$AwayTeam<-paste(prima$AwayTeam,i,sep="")
  mydata <- rbind(mydata,prima)
}

names(mydata)
data<-mydata[,c(4:7)]
head(data)
data$HomeTeam<-as.factor(data$HomeTeam)
data$AwayTeam<-as.factor(data$AwayTeam)
summary(data)

hist(data$FTHG, breaks = seq(from=-0.5, to=7.5, by=1))
plot(table(data$FTHG))

lambda<-mean(data$FTHG)
curve(lambda^(x)/factorial(x)*exp(-lambda)*nrow(data), min(data$FTHG),max(data$FTHG), add=TRUE, col = "blue", lwd=2)

# Optimal Grouping --------------------------------------------------------

data$FTHG<-data$FTHG+0.00000001
reduce_levels <- mergeFactors(response =log(data$FTHG) , factor = data$HomeTeam)
plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )
og=cutTree(reduce_levels)
data$optimal_groupH=og
data$optimal_groupH =as.factor(as.numeric(data$optimal_groupH))
head(data)

reduce_levels <- mergeFactors(response = log(data$FTHG) , factor = data$AwayTeam)
plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )
og=cutTree(reduce_levels)
data$optimal_groupA=og
data$optimal_groupA =as.factor(as.numeric(data$optimal_groupA))
head(data)

#plot(data$HomeTeam,log(data$FTHG))
#plot(data$optimal_groupH,log(data$FTHG))

#plot(data$AwayTeam,log(data$FTHG))
#plot(data$optimal_groupA,log(data$FTHG))

data$FTAG<-data$FTAG+0.00000001
reduce_levels <- mergeFactors(response =log(data$FTAG) , factor = data$HomeTeam)
plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )
og=cutTree(reduce_levels)
data$optimal_groupH2=og
data$optimal_groupH2 =as.factor(as.numeric(data$optimal_groupH2))
head(data)

reduce_levels <- mergeFactors(response = log(data$FTAG) , factor = data$AwayTeam)
plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )
og=cutTree(reduce_levels)
data$optimal_groupA2=og
data$optimal_groupA2 =as.factor(as.numeric(data$optimal_groupA2))
head(data)


# Modello log-lineare -----------------------------------------------------

train<-data #[c(1:40,258:nrow(data)),]
#test<-data[c(41:257),]

mod0 <- glm(FTHG ~ optimal_groupH+optimal_groupA, 
            data = train, family = poisson)
summary(mod0)

pchisq(deviance(mod0), df = df.residual(mod0), lower.tail = F)

mu1 <- predict(mod0, newdata=train, type="response")
train$goalcasapredict<-mu1

rmse <- function(x1,x2) sqrt(mean((x1-x2)^2))
rmse(mu1,train$FTHG)

mod1 <- glm(FTAG ~ optimal_groupH+optimal_groupA, 
            data = train, family = poisson)
summary(mod1)

pchisq(deviance(mod1), df = df.residual(mod1), lower.tail = F)

mu2 <- predict(mod1, newdata=train, type="response")
train$goaltrasfpredict<-mu2

rmse <- function(x1,x2) sqrt(mean((x1-x2)^2))
rmse(mu2,train$FTAG)



# Previsioni --------------------------------------------------------------

# mu1 <- predict(mod0, newdata=test, type="response")
# test$goalcasapredict<-mu1
# 
# rmse(mu1,test$FTHG)
# 
# mu2 <- predict(mod1, newdata=test, type="response")
# test$goaltrasfpredict<-mu2
# 
# rmse(mu2,test$FTAG)

train$gc<-round(train$goalcasapredict)
train$gt<-round(train$goaltrasfpredict)

train$finale<-ifelse(train$FTHG==train$FTAG,'X','NO')
train$finaleprevisto<-ifelse(train$gc==train$gt,'X','NO')

train[which(train$finale=='X' & train$finaleprevisto=='X'),]
nrow(train[which(train$finale=='X' & train$finaleprevisto=='X'),])/nrow(train[which(train$finaleprevisto=='X'),])


# test$gc<-round(test$goalcasapredict)
# test$gt<-round(test$goaltrasfpredict)
# 
# test$finale<-ifelse(test$FTHG==test$FTAG,'X','NO')
# test$finaleprevisto<-ifelse(test$gc==test$gt,'X','NO')
# 
# test[which(test$finale=='X' & test$finaleprevisto=='X'),]
# nrow(test[which(test$finale=='X' & test$finaleprevisto=='X'),])/nrow(test[which(test$finaleprevisto=='X'),])

# Box-Cox -----------------------------------------------------------------


library(MASS)
boxcoxreg1<-boxcox(mod1)
title("Lambda")
lambda=boxcoxreg1$x[which.max(boxcoxreg1$y)]
lambda

mod2<-lm(log(lambda) ~ data$optimal_groupH+data$optimal_groupA)
summary(mod2)

par(mfrow=c(2,2))
plot(mod1)
par(mfrow=c(1,1))

#mod2<-mod1

# GAM ---------------------------------------------------------------------


# library(mgcv)
# 
# G1 <- gam(data$FTHG ~ s(Stamina, k = -1, bs = "cs"), data = lav)
# summary(G1) # check the significance of your smooth term
# gam.check(G1)
# 
# #ho dovuto modificare gli knots delle due variabili perchè non c'erano abbastanza livelli#
# table(lav$Contract_Valid_Until)
# table(lav$International_Reputation)
# gam1 = gam(log(lav$Value) ~ Campionato + s(Age) + s(Potential) + s(Wage) + s(International_Reputation, k=5, bs="cs") + 
#              s(Contract_Valid_Until, k=9, bs="cs") + s(Volleys) + s(FKAccuracy) + s(Reactions) + 
#              s(Stamina), data=lav)
# summary(gam1)
# 
# 
# anova(modelloytr, gam1, test="LRT")


# Punti influenti ---------------------------------------------------------

library(car)
influencePlot(mod2, main="Influence Plot", sub="Circle size is proportial to Cook's Distance" )


data<-data[-which(cooks.distance(mod2)>4/(nrow(data))),]

mod3<-lm(log(data$FTHG) ~ data$optimal_groupH+data$optimal_groupA)
summary(mod3)

par(mfrow=c(2,2)) 
plot(mod3)
par(mfrow=c(1,1))


# eteroschedasticità ------------------------------------------------------

ncvTest(mod3)
coeftest(mod3, vcov = vcovHC(mod3, type="HC1"))
summary(mod3)

plot(data$FTHG,mod3$fitted.values)
