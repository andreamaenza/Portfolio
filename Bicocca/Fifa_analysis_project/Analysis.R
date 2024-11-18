lav <-SICOMINCIA
lav <- lavoro[,-c(1,2,3,5,17)]
lav$Preferred_Foot <- as.factor(lav$Preferred_Foot)
lav$Work_Rate <- as.factor(lav$Work_Rate)
lav$Body_Type <- as.factor(lav$Body_Type)
lav$OG_nazionalita <- as.factor(lav$OG_nazionalita)
lav$role <- as.factor(lav$role)
lav$Campionato <- as.factor(lav$Campionato)


hist(lav$Value, breaks=70)
summary(lav$Value)
boxplot(lav$Value)

fit_start <- lm(lav$Value ~ ., lav)

summary(fit_start, test="F")
drop1(fit_start, test="F")

par(mfrow=c(2,2)) 
plot(fit_start)
par(mfrow=c(1,1)) 

library(MASS)
selectedMod <- step(fit_start, direction="both", k = log(nrow(lav)))
selectedModAIC <- step(fit_start, direction="both")

inizialeAIC <-lm(lav$Value ~ Age + Overall + Potential + Wage + Special + International_Reputation + 
  Contract_Valid_Until + Height + Finishing + HeadingAccuracy + 
  Volleys + FKAccuracy + LongPassing + Acceleration + Agility + 
  Reactions + Balance + ShotPower + Stamina + Strength + Aggression + 
  Interceptions + Positioning + Vision + Penalties + Composure + 
  Marking + Release_Clause + role + Campionato, lav)

summary(inizialeAIC, test="F")
drop1(inizialeAIC, test="F")
par(mfrow=c(2,2)) 
plot(inizialeAIC)
par(mfrow=c(1,1))

iniziale <- lm(lav$Value ~ Age + Overall + Potential + Wage + Special + International_Reputation + 
                 Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                 Stamina + Release_Clause + Campionato, lav)

summary(iniziale, test="F")
drop1(iniziale, test="F")

par(mfrow=c(2,2)) 
plot(iniziale)
par(mfrow=c(1,1))

cov=attr(terms(iniziale), "term.labels") 
cov

b_covar <- lav[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(lav$Value)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)

inizialecol <- lm(lav$Value ~ Age + Overall + Potential + Wage + International_Reputation + 
                 Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                 Stamina + Release_Clause + Campionato, lav)

summary(inizialecol)
drop1(inizialecol, test="F")

cov=attr(terms(inizialecol), "term.labels") 
cov

b_covar <- lav[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(lav$Value)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)

inizialecol2 <- lm(lav$Value ~ Age + Potential + Wage + International_Reputation + 
                    Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                    Stamina + Release_Clause + Campionato, lav)

summary(inizialecol2)
drop1(inizialecol2, test="F")

cov=attr(terms(inizialecol2), "term.labels") 
cov

b_covar <- lav[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(lav$Value)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)
#ok.....

inizialecol2altern <- lm(lav$Value ~ Age + Overall + Wage + International_Reputation + 
                     Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                     Stamina + Release_Clause + Campionato, lav)


summary(inizialecol2altern)
drop1(inizialecol2altern, test="F")

cov=attr(terms(inizialecol2altern), "term.labels") 
cov

b_covar <- lav[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(lav$Value)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)

inizialecol2.1 <- lm(lav$Value ~ Age + Potential + Wage + International_Reputation + 
                     Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                     Stamina + Campionato, lav)

summary(inizialecol2.1)
drop1(inizialecol2.1, test="F")

cov=attr(terms(inizialecol2.1), "term.labels") 
cov

b_covar <- lav[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(lav$Value)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)



summary(iniziale)
summary(inizialecol)
summary(inizialecol2)
summary(inizialecol2.1)

par(mfrow=c(2,2)) 
plot(inizialecol2.1)
par(mfrow=c(1,1))
#-------------------------#

lav$Value <- lav$Value+0.01


inizialecol3 <- lm(lav$Value ~ Age + Potential + Wage + International_Reputation + 
                     Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                     Stamina + Campionato, lav)
library(MASS)
boxcoxreg1<-boxcox(inizialecol3)
title("Lambda")
lambda=boxcoxreg1$x[which.max(boxcoxreg1$y)]
lambda

modelloytr <- lm(log(lav$Value) ~ Age + Potential + Wage + International_Reputation + 
    Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
    Stamina + Campionato, lav)

summary(modelloytr)
drop1(modelloytr, test="F")

par(mfrow=c(2,2)) 
plot(modelloytr)
par(mfrow=c(1,1))


library(mgcv)

G1 <- gam(y ~ s(x, k = -1, bs = "cs"), data = dat)
summary(G1) # check the significance of your smooth term
gam.check(G1)

#ho dovuto modificare gli knots delle due variabili perchè non c'erano abbastanza livelli#
table(lav$Contract_Valid_Until)
table(lav$International_Reputation)
gam1 = gam(log(lav$Value) ~ Campionato + s(Age) + s(Potential) + s(Wage) + s(International_Reputation, k=5, bs="cs") + 
             s(Contract_Valid_Until, k=9, bs="cs") + s(Volleys) + s(FKAccuracy) + s(Reactions) + 
             s(Stamina), data=lav)
summary(gam1)


anova(modelloytr, gam1, test="LRT")

par(mfrow=c(1,1)) 
plot(gam1)
par(mfrow=c(1,1)) 

modellotgamp <- lm(log(lav$Value) ~ Campionato + Age + I(Age^2)  + Potential + Wage + International_Reputation + 
                    Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                    Stamina, data=lav)


summary(modelloytr)
summary(modellotgamp)
drop1(modellotgamp, test="F")

par(mfrow=c(2,2)) 
plot(modellotgamp)
par(mfrow=c(1,1))

# Outliers ----------------------------------------------------------------

library(car) 
influencePlot(modellotgamp, main="Influence Plot") 
lav[c(2373,2387),] #messi e suarez

cooksd <- cooks.distance(modellotgamp)
cd=data.frame(cooksd)

cutoff <- 4/(length(modellotgamp$residuals)-length(modellotgamp$coefficients)-2)

influ=data.frame(lav[cooksd > 0.01, ])  # influential row numbers
nrow(influ)
influ

lav[c(11805,1941),] #hanno 0 di valore di mercato perchè sono svincolati
stzed <- rstudent(modellotgamp)
lever <- hat(model.matrix(modellotgamp))
dffits1 <- dffits(modellotgamp)
cooksd <- cooks.distance(modellotgamp)

leva<-vector()
numleva <-vector()
j=0
soglial <- 110/17890
for(i in 1: length(lever)) {if(lever[i]>soglial) {leva[j]=lever[i]
numleva[j]=i
print(i)
j=j+1}}
leva
numleva
lav[c(262,265,268,314,5356,7203,10851),]

##Robust regression

library(robustbase) 
lmrobfit <- lmrob(modellotgamp) 
summary(lmrobfit)

drop1(lmrobfit, test="F")

summary(modelloytr)
summary(modellotgamp)
summary(lmrobfit)

par(mfrow=c(2,2)) 
plot(lmrobfit)
par(mfrow=c(1,1))

library(lmtest) #rimane eteroschedasticità...#
bptest(lmrobfit)

par(mfrow=c(3,3)) 
plot(lmrobfit)
par(mfrow=c(1,1))



#eliminando punti influenti
lav2 <- lav[-c(262,1941,2373,2387,5356,7203,9335,11246,11676,11805,12430,13504,13747,17801,17830),]
cucu<-vector()
numcucu<-vector()
for(i in 1: length(cooksd)) {if(cooksd[i]>0.01) {cucu[j]=cooksd[i]
numcucu[j]=i
print(i)
j=j+1}}

modellopinflu <- lm(log(lav2$Value) ~ Campionato + Age + I(Age^2)  + Potential + Wage + International_Reputation + 
                     Contract_Valid_Until + Volleys + FKAccuracy + Reactions + 
                     Stamina, data=lav2)

summary(modellopinflu)
par(mfrow=c(2,2)) 
plot(modellopinflu)
par(mfrow=c(1,1))
library(car)
ncvTest(modellopinflu)

library(lmtest)
library(sandwich)
coeftest(modellopinflu, vcov=vcovHC(modellopinflu))
summary(modellopinflu)
###Î

