options(scipen=999)
library(splitstackshape)
'%!in%' <- function(x,y)!('%in%'(x,y))

names(dataset)
dataset<-dataset[,-c(28:31)]

campionetrain<-stratified(dataset,"co_country_iso",0.8)
campionetest<-dataset[which(dataset$id %!in% campionetrain$id),]
rm(dataset)

# names(dataset)
# train.index <- sample(c(1:dim(dataset)[1]), dim(dataset)[1]*0.8) 
# campionetrain <- dataset[train.index, ]
# campionetest <- dataset[-train.index, ]
table(campionetest$company_woco_sanction)/nrow(campionetest)
table(campionetrain$company_woco_sanction)/nrow(campionetrain)

library(ROSE)
train.df<-ovun.sample(company_woco_sanction~., campionetrain, method='both', p=0.5,N=16000)
train.df<-train.df$data
test.df<-ovun.sample(company_woco_sanction~., campionetest, method='both', p=0.5,N=4000)
test.df<-test.df$data
rm(campionetest,campionetrain)


train.df<-train.df[,-c(1,2)]
test.df<-test.df[,-c(1,2)]
table(train.df$company_woco_sanction)/nrow(train.df)
table(test.df$company_woco_sanction)/nrow(test.df)

# dati1<-dati1[,-c(1,2)]
# diviso<-dati1
# 
# set.seed(7)
# train.index <- sample(c(1:dim(diviso)[1]), dim(diviso)[1]*0.6) 
# train.df <- diviso[train.index, ]
# test.df <- diviso[-train.index, ]

train.df$company_woco_sanction=ifelse(train.df$company_woco_sanction==1,"yes","no")
train.df$company_woco_sanction <- as.factor(train.df$company_woco_sanction)
test.df$company_woco_sanction=ifelse(test.df$company_woco_sanction==1,"yes","no")
test.df$company_woco_sanction <- as.factor(test.df$company_woco_sanction)
table(train.df$company_woco_sanction)/nrow(train.df)
table(test.df$company_woco_sanction)/nrow(test.df)

library(caret)
#set.seed(7)
metric <- "Sens"
fitControl <- trainControl(method = "cv", number=5, summaryFunction = twoClassSummary, classProbs = TRUE)
albero <- train(company_woco_sanction ~ ., data = train.df, 
                method = "rpart",
                metric=metric,
                trControl = fitControl, tuneLength=50);albero

albero$resample #5 fold della cp con accuracy cv migliore
albero$results
getTrainPerf(albero)
plot(albero)

#set.seed(7)
Vimportance <- varImp(albero, scale=TRUE)
Vimportance
plot(Vimportance)

#set.seed(7)

best_tree.pred2 <- predict(albero, test.df,type = "raw")
confusionMatrix(best_tree.pred2, test.df$company_woco_sanction, positive="yes")

#set.seed(7)
best_tree.pred3 <- predict(albero, train.df,type = "raw")
confusionMatrix(best_tree.pred3, train.df$company_woco_sanction, positive="yes")

#Sensitivity train=1 Sensitivity test=0.3730 Sensitivity

# Logistico ---------------------------------------------------------------

set.seed(7)
calciolo <- train.df
calciolo$company_woco_sanction <- as.factor(calciolo$company_woco_sanction)

# nzv <- nearZeroVar(calciolo, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
# nzv

names(calciolo)

calciolo <- calciolo[,-c(8,11,12,20,26)]
set.seed(7)
split <- createDataPartition(y=calciolo$company_woco_sanction, p = 0.66, list = FALSE)
trainlo <- calciolo[split,]
testlo <-  calciolo[-split,]

#fit <- glm(trainlo$Punti~. , data=trainlo, family="binomial")
#library(MASS)
#step <- stepAIC(fit, direction="both")

levels(trainlo$company_woco_sanction) <- c("X0", "X1")

#set.seed(7)
metric<-"Sens"
grid = expand.grid(.alpha=1,.lambda=seq(0, 0.23, by = 0.01))
Control=trainControl(method= "cv",number=5, summaryFunction = twoClassSummary,classProbs=TRUE)
glm_lasso=train(company_woco_sanction~.,data=train.df , method = "glmnet",family ="binomial",
                trControl = Control,preProcess=c("nzv","zv"),metric=metric, tuneGrid=grid)
glm_lasso
Vimportance <- varImp(glm_lasso, scale=TRUE)
Vimportance
plot(Vimportance)
# tuning lambda maximizing cv-accuracy (as default)
# we wil see that tuning can be done maximizing what we want: sensitivity, specificity, ASE, loglikelihood, ROC.... 
plot(glm_lasso)
getTrainPerf(glm_lasso)

#set.seed(7)
#levels(test.df$company_woco_sanction) <- c("no", "yes")
#test.df$company_woco_sanction<-as.factor(test.df$company_woco_sanction)
table(test.df$company_woco_sanction)
pred_test <- predict(glm_lasso, test.df, type="raw")
pred_test2 <- predict(glm_lasso, train.df, type="raw")

library(caret)
confusionMatrix(pred_test, test.df$company_woco_sanction, positive="yes") #Accuracy test:0.864
confusionMatrix(pred_test2, train.df$company_woco_sanction, positive="yes")


# Naive Bayes -------------------------------------------------------------
trainaiv<-train.df
testnaiv<-test.df
trainaiv$company_woco_sanction=ifelse(trainaiv$company_woco_sanction==1, "c1", "c0")
trainaiv$company_woco_sanction<- as.factor(trainaiv$company_woco_sanction)

testnaiv$company_woco_sanction=ifelse(testnaiv$company_woco_sanction==1, "c1", "c0")
testnaiv$company_woco_sanction<- as.factor(testnaiv$company_woco_sanction)

#set.seed(7)
library(caret)
# redo with subset of numeric vars
numeric <- sapply(trainaiv, function(x) is.numeric(x))
numeric <-trainaiv[, numeric]

#set.seed(7)
# library(corrgram)
# corrgram(numeric, order=TRUE,
#          upper.panel=panel.cor, main="vote")
correlatedPredictors = findCorrelation(cor(numeric), cutoff = 0.90, names = TRUE)
correlatedPredictors

#library(PerformanceAnalytics)
#chart.Correlation(numeric , histogram=TRUE, pch=22)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% correlatedPredictors)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% correlatedPredictors)]
#set.seed(7)
names(trainaiv)
#trainaiv <- trainaiv[,-c(5)]
#testnaiv<-testnaiv[,-c(5)]

nzv <- nearZeroVar(trainaiv, saveMetrics = TRUE) #--> aia, home tactic level e away tactic level sono afflitte da nzv...
nzv<-nzv[-1,]
nominzv<-rownames(nzv[which(nzv$nzv==T),])

names(trainaiv)
trainaiv<-trainaiv[ , !(names(trainaiv) %in% nominzv)]
testnaiv<-testnaiv[ , !(names(testnaiv) %in% nominzv)]

library(klaR)
#set.seed(7)
naive_all4 <- NaiveBayes(company_woco_sanction ~ ., data = trainaiv, usekernel = FALSE)
naive_all4$apriori #la proporzione del dataset di train
plot(naive_all4)
pred_test <- predict(naive_all4, testnaiv, type="class")
pred_test2 <- predict(naive_all4, trainaiv, type="class")

library(caret)
confusionMatrix(pred_test$class, testnaiv$company_woco_sanction, positive="c1") #Accuracy test 0.7735
confusionMatrix(pred_test2$class, trainaiv$company_woco_sanction, positive="c1")


# Random forest -----------------------------------------------------------

levels(train.df$company_woco_sanction) <- c("X0", "X1")

#set.seed(7)
library(caret)
#seed <- 7
#set.seed(seed)
control <- trainControl(method="cv", number=5, search="grid", summaryFunction = twoClassSummary,classProbs = TRUE)
tunegrid <- expand.grid(.mtry=c(1:20))
randomf <- train(company_woco_sanction~., data=train.df, method="rf", tuneGrid=tunegrid, metric=metric, ntree=10, trControl=control)

plot(randomf) #5*250*10=12500 alberi largest (codiaz)

randomf$results
getTrainPerf(randomf)
randomf$resample

#set.seed(7)
Vimportance <- varImp(randomf)
head(Vimportance)
plot(Vimportance)

#set.seed(7)
levels(test.df$company_woco_sanction) <- c("X0", "X1")
test.df$company_woco_sanction<-as.factor(test.df$company_woco_sanction)
pred_test <- predict(randomf, test.df, type="raw")
pred_test2 <- predict(randomf, train.df, type="raw")

confusionMatrix(pred_test, test.df$company_woco_sanction, positive="X1") #Accuracy test:0.8619
confusionMatrix(pred_test2, train.df$company_woco_sanction, positive="X1")


# Nearest neighbor --------------------------------------------------------
train.df$company_woco_sanction<-as.factor(train.df$company_woco_sanction)
#set.seed(7)
fit <- glm(train.df$company_woco_sanction~. , data=train.df, family="binomial")
library(MASS)
selectedMod <- step(fit, direction="both", k = log(nrow(train.df)))
trainnn<-selectedMod$model
colnames(trainnn)[1]<-"company_woco_sanction"
testnn<-test.df[ , (names(test.df) %in% names(trainnn))]
levels(trainnn$company_woco_sanction) <- c("X0", "X1")
testnn$company_woco_sanction<-as.factor(testnn$company_woco_sanction)
levels(testnn$company_woco_sanction) <- c("X0", "X1")



#set.seed(7)
metric<-"Sens"
ctrl <- trainControl(method = "cv", number=5 , savePredictions=T,summaryFunction = twoClassSummary,search="grid", classProbs = TRUE)
tunegrid <- expand.grid(k=c(1:10)) #n vicini
knn <- train(company_woco_sanction~., data=trainnn, method="knn",  
             tuneGrid=tunegrid, trControl=ctrl, metric=metric,
             preProcess = c("center", "scale", "nzv","zv"))

knn
plot(knn) #5*250*10=12500 alberi largest (codiaz)

library(caret)

knn$results
getTrainPerf(knn)
knn$resample



pred_test <- predict(knn, testnn, type="raw")
pred_test2 <- predict(knn, trainnn, type="raw")

confusionMatrix(knn)
#Accuracy CV: 0.846

confusionMatrix(pred_test, testnn$company_woco_sanction, positive="X1") #Accuracy test:0.8492
confusionMatrix(pred_test2, trainnn$company_woco_sanction, positive="X1")


# Neural net --------------------------------------------------------------

#set.seed(7)

#set.seed(7)
metric<-"Sens"
ctrl = trainControl(method="cv", number=5, classProbs = TRUE, search="grid", savePredictions = TRUE,summaryFunction = twoClassSummary)
nnetFit_CV <- train(trainnn[,-1], trainnn$company_woco_sanction,
                    method = "nnet", 
                    tuneLength = 5,
                    metric=metric,
                    preProcess = c("center","scale","corr", "zv","nzv"), trControl=ctrl,
                    trace = TRUE,
                    maxit = 100)

plot(nnetFit_CV)
plot(nnetFit_CV$results[2],nnetFit_CV$results[3])
nnetFit_CV$results
getTrainPerf(nnetFit_CV)

#set.seed(7)
pred_test <- predict(nnetFit_CV, testnn, type="raw")
pred_test2 <- predict(nnetFit_CV, trainnn, type="raw")

confusionMatrix(nnetFit_CV)
#Accuracy CV: 0.8625

confusionMatrix(pred_test, testnn$company_woco_sanction, positive="X1") #Accuracy test:0.8651
confusionMatrix(pred_test2, trainnn$company_woco_sanction, positive="X1") #Accuracy training:0.8881


# Stacking ----------------------------------------------------------------

pred_testlo <- predict(glm_lasso, test.df, type="prob")
pred_testnaiv <- predict(naive_all4, testnaiv, type="prob")
pred_testnaiv<-pred_testnaiv$posterior
pred_testnaiv<-as.data.frame(pred_testnaiv)
posterior<-cbind(pred_testlo$yes,pred_testnaiv$c1, test.df$company_woco_sanction)
posterior<-as.data.frame(posterior)
posterior$V3<-as.factor(posterior$V3)

glm_stacking<-glm(V3~.,data=posterior,family=binomial(link="logit"))

predict(glm_stacking)
plot(sort(glm_stacking$fitted.values))
posteriorglm_stacking<-glm_stacking$fitted.values
caso <- cbind(posterior,posteriorglm_stacking)
stacking<-ifelse(posteriorglm_stacking>0.5,"X1","X0")
stacking<-as.factor(stacking)
test.df$company_woco_sanction<-as.factor(test.df$company_woco_sanction)
levels(test.df$company_woco_sanction)<-c("X0","X1")
confusionMatrix(stacking, test.df$company_woco_sanction, positive="X1")


# ROC ---------------------------------------------------------------------

pred_probrO=predict(glm_lasso,newdata=test.df,type=c("prob"))[,2]
pred_probr1=predict(naive_all4,newdata=testnaiv,type=c("prob"))
pred_probr1<-(pred_probr1$posterior)[,2]
pred_probr2=glm_stacking$fitted.values

library(pROC)
a=roc(company_woco_sanction ~ pred_probrO, data = test.df)
b=roc(company_woco_sanction ~ pred_probr1, data = testnaiv)
c=roc(company_woco_sanction ~ pred_probr2, data = test.df)

metauc <- data.frame(rbind(a$auc,b$auc,c$auc))
colnames(metauc)<-"AUC"
nomimod <- c("Logistico", "Naive Bayes","Stacking")
metauc<-cbind(nomimod,metauc);

y0=test.df$company_woco_sanction;y0=ifelse(y0=="X1",1,0)
y1=testnaiv$company_woco_sanction;y1=ifelse(y1=="c1",1,0)
y2=test.df$company_woco_sanction;y2=ifelse(y2=="X1",1,0)

library(ROCR)
pred0 <- prediction(pred_probrO,y0)
pred1 <- prediction(pred_probr1,y1)
pred2 <- prediction(pred_probr2,y2)

# this step do nothing, useful only to have an ROCR object..giving us all metric when varying threshold

# roc curve
roc.perf0 = performance(pred0, measure = "tpr", x.measure = "fpr")
roc.perf1 = performance(pred1, measure = "tpr", x.measure = "fpr")
roc.perf2 = performance(pred2, measure = "tpr", x.measure = "fpr")

plot(roc.perf0,col="Red", lwd=2)
par(new=TRUE)
plot(roc.perf1,col="Yellow", lwd=2)
par(new=TRUE)
plot(roc.perf2,col="Blue", lwd=2)


legend(
  "bottomright",
  legend = nomimod, # traduco le modalit�
  fill = c("Red","Yellow","Blue"),                      # palette
  bg = "white",                               # sfondo bianco
  title = "Modelli",
  cex = 0.8# inserisco il titolo
)

abline(a=0, b= 1,lwd=3)

# Curve lift --------------------------------------------------------------

copy=test.df

copy$predP=predict(glm_lasso,newdata=copy,type="prob")
head(copy$predP)

# use r1=bad as event
copy$predP=predict(glm_lasso,newdata=copy,type="prob")[,2]

library(funModeling)

gain_lift(data = copy, score = 'predP', target = 'company_woco_sanction')

copy2=test.df

copy2$predP=glm_stacking$fitted.values
head(copy2$predP)

library(funModeling)

gain_lift(data = copy2, score = 'predP', target = 'company_woco_sanction')

?aggregate


# Scelta soglia -----------------------------------------------------------

acc.perf = performance(pred2, measure = "sens")
plot(acc.perf,col="blue", lwd=2)
acc.perf2 = performance(pred2, measure = "spec")
plot(acc.perf2,add=T,col="red", lwd=2)

cut=as.data.frame(acc.perf2@x.values)
colnames(cut)="cut"
head(cut)

acc=as.data.frame(acc.perf2@y.values)
colnames(acc)="sens"

options(scipen=999)
sceltaso <- cbind(round(cut,3),round(acc,3));sceltaso

pos_max <- which.max(sceltaso$sens)
pos_max


migliorso<-sceltaso
abline(v=migliorso,col="green", lwd=2)

#Con lo stacking:
#soglia=0.377 sensitivity=0.877 specificity=0.793
#soglia=0.248 sensitivity=0.918 specificity=0.738
